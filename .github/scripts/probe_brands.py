"""Manual probe: Shopify hain ya nahi, sale collections kaun si, product_type kya hain."""
import collections
import time

import requests

H = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Accept": "application/json",
}
BRANDS = {
    "Bonanza Satrangi": ["https://bonanzasatrangi.com", "https://www.bonanzasatrangi.com"],
    "Breakout": ["https://breakout.com.pk"],
    "Maria B.": ["https://mariab.pk", "https://www.mariab.pk"],
    "Edenrobe": ["https://edenrobe.com", "https://www.edenrobe.com"],
    "Alkaram": ["https://www.alkaramstudio.com", "https://alkaramstudio.com"],
}
KEYS = ("sale", "clearance", "discount", "off")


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


for brand, bases in BRANDS.items():
    print("\n" + "=" * 60 + "\n" + brand, flush=True)
    base_ok, cols = None, []
    for base in bases:
        try:
            r = get(base + "/collections.json?limit=250")
        except Exception as e:
            print(f"  ERR {base}: {type(e).__name__}")
            continue
        print(f"  {r.status_code} | {r.url}")
        try:
            cols = r.json()["collections"]
            base_ok = base
            break
        except Exception:
            print("  Shopify JSON nahi mila:", r.text[:100].replace("\n", " "))
    if not base_ok:
        continue

    print(f"  Shopify OK | kul collections: {len(cols)}")
    print("  saari handles:", ", ".join(c["handle"] for c in cols)[:1500])
    sale = [c for c in cols if any(k in (c["handle"] + " " + c["title"]).lower() for k in KEYS)]
    print(f"  sale jaisi collections: {len(sale)}")
    for c in sale[:15]:
        print(f"   - {c['handle']} | {c['title']} | products: {c.get('products_count')}")

    for c in sale[:3]:
        time.sleep(5)
        r = get(f"{base_ok}/collections/{c['handle']}/products.json?limit=250")
        print(f"\n  [{c['handle']}] {r.status_code}")
        if r.status_code != 200:
            continue
        prods = r.json().get("products", [])
        types, disc, samples = collections.Counter(), 0, []
        for p in prods:
            v = p.get("variants") or []
            try:
                price = min(float(x["price"]) for x in v)
                was = max(float(x.get("compare_at_price") or 0) for x in v)
            except Exception:
                continue
            if was > price:
                disc += 1
                types[p.get("product_type") or "-"] += 1
                if len(samples) < 6:
                    samples.append(f"{p['title'][:45]} | {price:.0f} (was {was:.0f}) | type: {p.get('product_type') or '-'}")
        print(f"  products: {len(prods)} | asli discount wale: {disc}")
        print("  product_type (discount wale):", dict(types.most_common(15)))
        for s in samples:
            print("   -", s)
    time.sleep(10)
