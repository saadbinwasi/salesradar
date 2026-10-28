"""Manual probe 2: badi sale collections poori, unique products, types/tags/prefix."""
import collections
import time

import requests

H = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Accept": "application/json",
}
TARGETS = {
    "Bonanza Satrangi": ("https://bonanzasatrangi.com", [
        "azadi-sale-26-copy", "20-off", "30-off", "40-off", "50-off", "60-off",
        "men-20-off", "men-30-off", "festive-edit-ready-to-wear-30"]),
    "Breakout": ("https://breakout.com.pk", [
        "upto-50-off-summer-sale-breakout-overall", "kids-sale"]),
    "Maria B.": ("https://mariab.pk", [
        "all-sale", "flat-20", "flat-30", "flat-40", "formals-sale-viewall",
        "m-basic-flat-20-off", "m-basic-flat-30-off", "m-basic-flat-40-off"]),
    "Edenrobe": ("https://edenrobe.com", [
        "sale", "women-sale", "men-sale"]),
    "Alkaram": ("https://www.alkaramstudio.com", [
        "20-off", "25-off", "30-off", "40-off", "45-off", "50-off", "60-off"]),
}


def get(url):
    r = None
    for _ in range(3):
        r = requests.get(url, headers=H, timeout=30)
        if r.status_code != 429:
            return r
        try:
            wait = int(r.headers.get("retry-after", "60")) + 5
        except ValueError:
            wait = 65
        print(f"  429, {wait}s ruk raha hoon", flush=True)
        time.sleep(wait)
    return r


def fetch_all(base, handle, max_pages=30):
    out = []
    for page in range(1, max_pages + 1):
        r = get(f"{base}/collections/{handle}/products.json?limit=250&page={page}")
        if r.status_code != 200:
            print(f"    [{handle}] page {page}: HTTP {r.status_code}")
            break
        prods = r.json().get("products", [])
        if not prods:
            break
        out.extend(prods)
        if len(prods) < 250:
            break
        time.sleep(1.5)
    return out


def is_disc(p):
    v = p.get("variants") or []
    try:
        price = min(float(x["price"]) for x in v)
        was = max(float(x.get("compare_at_price") or 0) for x in v)
    except Exception:
        return False
    return was > price


def tag_list(p):
    t = p.get("tags")
    if isinstance(t, list):
        return [x.strip().lower() for x in t if x and x.strip()]
    return [x.strip().lower() for x in str(t or "").split(",") if x.strip()]


for brand, (base, handles) in TARGETS.items():
    print("\n" + "=" * 60 + "\n" + brand, flush=True)
    union = {}
    for h in handles:
        prods = fetch_all(base, h)
        disc = [p for p in prods if is_disc(p)]
        print(f"  {h}: fetched {len(prods)} | discounted {len(disc)}", flush=True)
        for p in disc:
            union.setdefault(p["id"], p)
        time.sleep(3)

    items = list(union.values())
    in_stock = sum(1 for p in items if any(v.get("available") for v in (p.get("variants") or [])))
    print(f"  UNIQUE discounted: {len(items)} | in stock (koi variant available): {in_stock}")

    types = collections.Counter(p.get("product_type") or "-" for p in items)
    first = {}
    for p in items:
        first.setdefault(p.get("product_type") or "-", p["title"][:60])
    print("  count | product_type | example title")
    for t, c in types.most_common(40):
        print(f"   {c:5d} | {t} | {first[t]}")

    tags = collections.Counter(t for p in items for t in tag_list(p))
    print("  top tags:", dict(tags.most_common(30)))
    print("  vendors:", dict(collections.Counter(p.get("vendor") or "-" for p in items).most_common(8)))

    pre = collections.Counter(
        ((p["title"].split(" | ")[0].strip()[:12] if " | " in p["title"] else "(no prefix)"),
         p.get("product_type") or "-")
        for p in items
    )
    if any(k[0] != "(no prefix)" for k in pre):
        print("  title prefix x type:")
        for (a, b), c in pre.most_common(30):
            print(f"   {c:5d} | {a} | {b}")
