"""Scrape mein gayab hue products ko brand ki site par ek ek check karo."""
import json
import time
from concurrent.futures import ThreadPoolExecutor

import requests


def check_page(product, url):
    """Sapphire / Khaadi: product page par stock aur sale price dono dekho."""
    from bs4 import BeautifulSoup
    from khaadi_scraper import get_price, proxy_kwargs
    import khaadi_sizes
    import sapphire_sizes

    khaadi = "khaadi.com" in url
    if not khaadi and "sapphire" not in url:
        return "unknown", None
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"},
                             **(proxy_kwargs() if khaadi else {}))
            if r.status_code in (404, 410):
                return "dead", None
            if r.status_code == 200:
                if khaadi and "pk.khaadi.com" not in r.url:
                    return "unknown", None
                if khaadi:
                    sizes = khaadi_sizes.parse_sizes(r.text, khaadi_sizes.product_id_from_url(url))
                    if sizes is None:
                        return "unknown", None
                    in_stock = any(s["available"] for s in sizes)
                else:
                    sizes = sapphire_sizes.parse_sizes(r.text)
                    in_stock = (any(s["available"] for s in sizes) if sizes
                                else sapphire_sizes.page_in_stock(r.text))
                if not in_stock:
                    return "dead", None
                soup = BeautifulSoup(r.text, "html.parser")
                box = soup.select_one(".product-detail .prices") or soup.select_one(".prices")
                if box is None:
                    return "unknown", None
                original = get_price(box.select_one(".strike-through .value"))
                price = get_price(box.select_one(".sales .value"))
                if not original or not price or original <= price:
                    return "dead", None
                return "live", {**product, "sizes": sizes, "price": price, "original_price": original,
                                "discount_percentage": round((original - price) / original * 100, 2)}
        except requests.RequestException:
            pass
        time.sleep(3 * (attempt + 1))
    return "unknown", None


def check(product):
    """("live", updated) / ("dead", None) / ("unknown", None)"""
    url = str(product.get("product_url") or "").split("?")[0].rstrip("/")
    if "sapphire" in url or "/products/" not in url:
        return check_page(product, url)
    for attempt in range(3):
        try:
            r = requests.get(url + ".js", timeout=15, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 404:
                return "dead", None
            if r.status_code == 200:
                variants = r.json()["variants"]
                on_sale = [v for v in variants if v.get("available")
                           and (v.get("compare_at_price") or 0) > (v.get("price") or 0)]
                if not on_sale:
                    return "dead", None
                return "live", refresh(product, r.json(), on_sale)
        except (requests.RequestException, ValueError, KeyError, TypeError):
            pass
        time.sleep(3 * (attempt + 1))
    return "unknown", None


def refresh(product, data, on_sale):
    """Price aur size stock taaza karo (.js mein price paisa mein hota hai)."""
    best = min(on_sale, key=lambda v: v["price"])
    price, original = best["price"] / 100, best["compare_at_price"] / 100
    out = {**product, "price": price, "original_price": original,
           "discount_percentage": round((original - price) / original * 100, 2)}
    names = [str(o.get("name") if isinstance(o, dict) else o).lower() for o in data.get("options") or []]
    index = next((i for i, n in enumerate(names) if "size" in n), None)
    if index is not None and product.get("sizes"):
        live = {str(v.get("option%d" % (index + 1))).strip() for v in on_sale}
        out["sizes"] = [{**s, "available": s.get("size") in live} for s in product["sizes"]]
    return out


def merge_verified(old_raw, new_path):
    """Naye products + purane jo abhi bhi in stock + sale par hain. False = check nahi ho saka."""
    try:
        old = json.loads(old_raw.decode("utf-8"))
        new = json.loads(new_path.read_text(encoding="utf-8"))
        old_list = old if isinstance(old, list) else old["products"]
        new_list = new if isinstance(new, list) else new["products"]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    seen = {p.get("product_url") for p in new_list}
    missing = [p for p in old_list if p.get("product_url") not in seen]
    if any(x in str(m.get("product_url")) for m in missing for x in ("sapphire", "khaadi")):
        return False  # in ka checker abhi bharose ke qabil nahi
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(check, missing))
    unknown = sum(1 for state, _ in results if state == "unknown")
    live = [p for state, p in results if state == "live"]
    print(f"[verify] {new_path.name}: {len(missing)} gayab, {len(live)} live, "
          f"{len(missing) - len(live) - unknown} sold out/hate, {unknown} check nahi huay", flush=True)
    new_list.extend(live)
    new_path.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
    return True
