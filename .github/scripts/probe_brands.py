"""Probe 6: 5 candidate brands (Sana Safinaz, Beechtree, Diners, Amir Adnan, The Hijab Company).
Har brand ka sahi domain dhoondta hai (Shopify collections.json), sale-jaisi collections ki ginti,
discount wale products ke types/tags/titles/vendor. Sirf parhta hai. Kuch badalta nahi."""
import collections
import re
import time

import requests

CANDIDATES = {
    "Sana Safinaz": ["https://pk.sanasafinaz.com", "https://www.sanasafinaz.com", "https://sanasafinaz.com"],
    "Beechtree": ["https://beechtree.pk", "https://www.beechtree.pk"],
    "Diners": ["https://diners.com.pk", "https://www.diners.com.pk"],
    "Amir Adnan": ["https://amiradnan.com", "https://www.amiradnan.com"],
    "The Hijab Company": [
        "https://thehijabcompany.com",
        "https://www.thehijabcompany.com",
        "https://thehijabcompany.pk",
        "https://www.thehijabcompany.pk",
    ],
}
SALEISH = re.compile(r"sale|off|discount|clearance|flat|upto|deal|%|percent|loose|formals?-", re.I)
JUNK = re.compile(r"copy|old|ghost|test|draft|hello2026", re.I)

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130.0 Safari/537.36",
    "Accept": "application/json",
})


def get(url, params=None):
    r = None
    for attempt in range(5):
        r = s.get(url, params=params, timeout=40)
        if r.status_code == 429:
            time.sleep(10 * (attempt + 1))
            continue
        return r
    return r


def find_base(urls):
    for base in urls:
        try:
            r = get(f"{base}/collections.json", {"limit": 1})
            ok = r.status_code == 200 and "collections" in r.json()
            print(f"    try {base}: HTTP {r.status_code} shopify={ok}")
            if ok:
                return base
        except Exception as e:  # noqa: BLE001
            print(f"    try {base}: FAIL {type(e).__name__}: {str(e)[:90]}")
    return None


def collections_of(base):
    found = []
    for page in range(1, 6):
        r = get(f"{base}/collections.json", {"limit": 250, "page": page})
        if r.status_code != 200:
            break
        batch = r.json().get("collections", [])
        if not batch:
            break
        found += batch
        if len(batch) < 250:
            break
        time.sleep(0.4)
    return found


def discounted(p):
    for v in p.get("variants") or []:
        try:
            price = float(v.get("price") or 0)
            cmp_ = float(v.get("compare_at_price") or 0)
        except ValueError:
            continue
        if v.get("available") is True and price > 0 and cmp_ > price:
            return True
    return False


def products_of(base, handle):
    items = []
    for page in range(1, 26):
        r = get(f"{base}/collections/{handle}/products.json", {"limit": 250, "page": page})
        if r.status_code != 200:
            break
        batch = r.json().get("products", [])
        items += batch
        if len(batch) < 250:
            break
        time.sleep(0.4)
    return items


def tag_list(p):
    t = p.get("tags") or []
    if isinstance(t, str):
        t = [x.strip() for x in t.split(",")]
    return [str(x) for x in t]


for brand, urls in CANDIDATES.items():
    print("=" * 70)
    print(brand)
    base = find_base(urls)
    if not base:
        print("  KOI DOMAIN SHOPIFY JSON NAHI DE RAHA (ya DNS/blocked)")
        continue
    print("  BASE:", base)
    cols = collections_of(base)
    cand = [c for c in cols if SALEISH.search(c.get("handle", "") + " " + c.get("title", ""))]
    print(f"  kul collections: {len(cols)} | sale-jaisi: {len(cand)}")
    data = {}
    prod_by_id = {}
    for c in cand:
        h = c["handle"]
        try:
            prods = products_of(base, h)
        except Exception as e:  # noqa: BLE001
            print(f"  {h}: fail {e}")
            continue
        ids = set()
        for p in prods:
            if discounted(p):
                ids.add(str(p["id"]))
                prod_by_id[str(p["id"])] = p
        data[h] = (c.get("title", ""), len(prods), ids)
        time.sleep(0.3)

    print("\n  --- har collection: handle | title | products | discount wale ---")
    for h, (t, n, ids) in sorted(data.items(), key=lambda kv: -len(kv[1][2])):
        flag = "  [JUNK?]" if JUNK.search(h + " " + t) else ""
        print(f"  {h:46} | {t[:34]:34} | {n:5} | {len(ids):5}{flag}")

    allids = set().union(*[v[2] for v in data.values()]) if data else set()
    print(f"\n  UNION (sab sale-jaisi): {len(allids)} discount wale products")

    covered, chosen = set(), []
    pool = {h: v for h, v in data.items() if not JUNK.search(h + " " + v[0])}
    while True:
        best = max(pool.items(), key=lambda kv: len(kv[1][2] - covered), default=None)
        if not best or not (best[1][2] - covered):
            break
        gain = len(best[1][2] - covered)
        covered |= best[1][2]
        chosen.append((best[0], gain))
        pool.pop(best[0])
    print("  --- greedy minimal cover ---")
    for h, gain in chosen:
        print(f"   + {h:46} naye: {gain}")
    print(f"  covered {len(covered)} / union {len(allids)}")

    items = [prod_by_id[i] for i in allids]
    if not items:
        continue
    print("\n  --- discount wale products: product_type ginti (top 30) ---")
    types = collections.Counter((p.get("product_type") or "-") for p in items)
    for t, n in types.most_common(30):
        sample = [p["title"] for p in items if (p.get("product_type") or "-") == t][:2]
        print(f"   {n:5}  {t[:34]:34} | {' || '.join(x[:40] for x in sample)}")
    print("\n  --- vendor ---")
    print("  ", dict(collections.Counter((p.get("vendor") or "-") for p in items).most_common(8)))
    print("\n  --- tags (top 40) ---")
    tags = collections.Counter(t for p in items for t in tag_list(p))
    print("  ", dict(tags.most_common(40)))
    print("\n  --- title ke pehle lafz (top 25) ---")
    first = collections.Counter((p.get("title") or "").split(" ")[0].upper() for p in items)
    print("  ", dict(first.most_common(25)))
    print("\n  --- gender ke ishare (men/women/kids/boys/girls/unisex) type+tags+title mein ---")
    cues = collections.Counter()
    for p in items:
        blob = " ".join([p.get("title") or "", p.get("product_type") or ""] + tag_list(p)).lower()
        for w in ("men", "women", "kids", "boys", "girls", "unisex", "ladies", "gents"):
            if re.search(rf"\b{w}\b", blob):
                cues[w] += 1
    print("  ", dict(cues))
