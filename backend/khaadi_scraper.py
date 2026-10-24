import json
import os
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from khaadi_sizes import attach_sizes, carry_sold_out_missing  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = BASE_DIR / "khaadi_products.json"

SALE_URLS = [
    "https://pk.khaadi.com/sale/",
    "https://pk.khaadi.com/sale/ready-to-wear/",
    "https://pk.khaadi.com/sale/fabrics/",
    "https://pk.khaadi.com/sale/tailored/",
    "https://pk.khaadi.com/sale/fragrances/",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/130.0.0.0 Safari/537.36"
}


def proxy_config():
    """KHAADI_PROXY set ho (jaise socks5h://127.0.0.1:9150) to sirf Khaadi ki
    requests us ke raaste jayengi. Khaadi GitHub ke US runner ko US site par
    bhej deta hai, isliye wahan Pakistan ke exit wali proxy chahiye."""
    url = os.environ.get("KHAADI_PROXY", "").strip()
    return {"http": url, "https": url} if url else None


def proxy_kwargs():
    proxies = proxy_config()
    return {"proxies": proxies} if proxies else {}


PAGE_CHECKS_FILE = BASE_DIR / "khaadi_page_checks.json"
MAX_PAGE_CHECKS_PER_RUN = 40
_page_checks_used = 0


def load_page_checks():
    try:
        return json.loads(PAGE_CHECKS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


PAGE_CHECKS = load_page_checks()


def save_page_checks():
    PAGE_CHECKS_FILE.write_text(
        json.dumps(PAGE_CHECKS, ensure_ascii=False, sort_keys=True, indent=0),
        encoding="utf-8",
    )


def breadcrumb_verdict(text):
    text = str(text or "")
    if "Home Ready To Wear" in text or "Home Sale Ready To Wear" in text:
        return "R"
    if "Fabrics" in text:
        return "F"
    return "?"


def fetch_breadcrumb_verdict(product_url):
    global _page_checks_used
    if _page_checks_used >= MAX_PAGE_CHECKS_PER_RUN:
        return None
    _page_checks_used += 1
    time.sleep(random.uniform(5, 9))
    try:
        response = requests.get(
            str(product_url).split("?")[0], headers=HEADERS, timeout=30,
            **proxy_kwargs(),
        )
    except requests.RequestException:
        return None
    if response.status_code != 200 or "pk.khaadi.com" not in response.url:
        return None
    soup = BeautifulSoup(response.text, "html.parser")
    parts = [
        el.get_text(" ", strip=True)
        for el in soup.select('[class*="breadcrumb"]')[:3]
    ]
    text = " ".join(parts)
    return breadcrumb_verdict(text) if text else None


def confirm_fabric_category(product_url, product_id):
    key = str(product_id)
    verdict = PAGE_CHECKS.get(key)
    if verdict is None:
        verdict = fetch_breadcrumb_verdict(product_url)
        if verdict is None:
            return "Fabrics"
        PAGE_CHECKS[key] = verdict
        save_page_checks()
    return "Ready To Wear" if verdict == "R" else "Fabrics"


def get_price(element):
    if not element:
        return None

    value = element.get("content")

    if value:
        try:
            return float(value)
        except (ValueError, TypeError):
            pass

    text = element.get_text(" ", strip=True)
    digits = "".join(char for char in text if char.isdigit() or char == ".")

    try:
        return float(digits) if digits else None
    except ValueError:
        return None


def scrape_products():
    session = requests.Session()
    session.headers.update(HEADERS)
    proxies = proxy_config()
    if proxies:
        session.proxies.update(proxies)
        print("Khaadi: proxy ON (sirf Khaadi ki requests)")

    products_by_url = {}

    for sale_url in SALE_URLS:
        print(f"\nOpening: {sale_url}")

        try:
            response = session.get(sale_url, timeout=30)
            response.raise_for_status()
        except requests.RequestException as error:
            print(f"Could not load page: {error}")
            continue

        # Khaadi kabhi kabhi doosre mulk ke IP ko apni US site par bhej deta hai
        # (prices dollars mein). Aise data ko kabhi save nahi karna.
        if "pk.khaadi.com" not in response.url:
            raise SystemExit(
                f"Khaadi ne region badal diya (redirect: {response.url}). "
                "Galat data save nahi kiya."
            )

        # Collect product cards from every page in this category.
        all_cards = []
        page_response = response
        seen_page_urls = {response.url}
        page_number = 1
        max_pages = 110

        while True:
            soup = BeautifulSoup(
                page_response.text,
                "html.parser",
            )
            page_cards = soup.select(".product-tile")
            all_cards.extend(page_cards)

            print(
                f"  Page {page_number}: "
                f"{len(page_cards)} product cards"
            )

            placeholder = soup.select_one(
                ".infinite-scroll-placeholder[data-grid-url]"
            )

            if not placeholder or not placeholder.get("data-grid-url"):
                break

            next_url = urljoin(
                page_response.url,
                placeholder["data-grid-url"],
            )

            if next_url in seen_page_urls:
                print("  Repeated page URL detected; stopping.")
                break

            if page_number >= max_pages:
                print(
                    f"  Safety limit reached ({max_pages} pages) "
                    "for this category."
                )
                break

            seen_page_urls.add(next_url)

            try:
                next_response = session.get(
                    next_url,
                    timeout=30,
                )
                next_response.raise_for_status()
            except requests.RequestException as error:
                print(f"  Could not load next page: {error}")
                break

            final_url = str(getattr(next_response, "url", "") or "")
            if final_url and "pk.khaadi.com" not in final_url:
                raise SystemExit(
                    f"Khaadi ne scrape ke beech region badal diya (redirect: {final_url}). "
                    "Galat data save nahi kiya."
                )

            next_soup = BeautifulSoup(
                next_response.text,
                "html.parser",
            )

            if not next_soup.select(".product-tile"):
                print("  No product cards on next page; stopping.")
                break

            page_response = next_response
            page_number += 1

        cards = all_cards
        print(f"Total product cards found: {len(cards)}")

        for card in cards:
            link = card.select_one("a[href]")
            if not link:
                continue

            product_url = urljoin(response.url, link["href"])
            product_url = product_url.split("?")[0]

            price_container = card.select_one(".price")
            if not price_container:
                continue

            original_element = price_container.select_one(
                ".strike-through .value"
            )
            sale_element = price_container.select_one(
                ".sales .value"
            )

            original_price = get_price(original_element)
            price = get_price(sale_element)

            # Only save products with a real discount.
            if (
                original_price is None
                or price is None
                or original_price <= price
                or price <= 0
            ):
                continue

            title_element = card.select_one(".pdp-link a, .pdp-link")
            title = (
                title_element.get_text(" ", strip=True)
                if title_element
                else ""
            )

            if not title:
                title = link.get_text(" ", strip=True)

            if not title:
                continue

            image = card.select_one("img")
            image_url = None

            if image:
                image_url = (
                    image.get("src")
                    or image.get("data-src")
                    or image.get("data-lazy")
                )

                if not image_url:
                    srcset = image.get("srcset", "")
                    if srcset:
                        image_url = srcset.split(",")[0].strip().split(" ")[0]

                if image_url:
                    image_url = urljoin(response.url, image_url)

            product_id = product_url.rstrip("/").split("/")[-1]

            discount = round(
                ((original_price - price) / original_price) * 100,
                2,
            )

            title_upper = title.upper()

            if any(word in title_upper for word in [
                "FRAGRANCE", "PERFUME", "MIST", "EAU DE"
            ]):
                category = "Fragrances"
            elif (
                "TAILORED" in title_upper
                or str(product_id).upper().startswith("T-")
            ):
                category = "Ready To Wear"
            elif any(word in title_upper for word in [
                "FABRIC", "UNSTITCHED", "LAWN SUIT", "3-PIECE"
            ]):
                category = "Fabrics"
            elif any(word in title_upper for word in [
                "KURTA", "SHIRT", "DRESS", "READY TO WEAR", "TROUSER"
            ]):
                category = "Ready To Wear"
            else:
                category = "Other"

            if category == "Fabrics":
                category = confirm_fabric_category(product_url, product_id)

            product = {
                "id": product_id,
                "brand": "Khaadi",
                "title": title,
                "product_type": category,
                "category": category,
                "gender": "Women",
                "product_url": product_url,
                "image_url": image_url,
                "currency": "PKR",
                "price": price,
                "original_price": original_price,
                "discount_percentage": discount,
                "available_discounted_variants": [],
                "selected_variant": "Default",
                "last_checked": datetime.now(timezone.utc).isoformat(),
            }

            products_by_url[product_url] = product

    products = list(products_by_url.values())

    # Sizes live only on product pages: one polite request per non-fabric product.
    size_stats = attach_sizes(products, session)
    print(f"Sizes: {size_stats}")

    # Products that dropped off the sale listing since the last run: look at their
    # own page. Sold out ones are kept (hidden by sizes) instead of lingering on
    # the site with stale data until the missing-runs grace ends.
    try:
        previous = json.loads(OUTPUT_FILE.read_text(encoding="utf-8")) if OUTPUT_FILE.exists() else {}
        previous_products = previous.get("products", []) if isinstance(previous, dict) else previous
    except Exception as error:
        print(f"Pichli file nahi padh saka, missing-check skip: {error}")
        previous_products = []
    carried, missing_stats = carry_sold_out_missing(
        previous_products, {p["product_url"] for p in products}, session
    )
    print(f"Missing products check: {missing_stats}")
    products.extend(carried)

    OUTPUT_FILE.write_text(
        json.dumps(
            {
                "total_products": len(products),
                "products": products,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print("\nScraping complete!")
    print("Discounted products saved:", len(products))
    print("Output file:", OUTPUT_FILE)

    for product in products[:10]:
        print(
            f"- {product['title']} | "
            f"Rs {product['price']:,.0f} | "
            f"{product['discount_percentage']}% off"
        )


if __name__ == "__main__":
    scrape_products()
