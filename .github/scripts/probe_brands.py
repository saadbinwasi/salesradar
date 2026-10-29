"""Probe 5: har naye brand ki sale-jaisi collections, har ek mein asli discount wale products,
aur kam se kam kitni collections se saare discount wale products aa jate hain (greedy).
Sirf parhta hai. Kuch badalta nahi."""
import re
import time

import requests

BRANDS = {
    "Bonanza Satrangi": "https://bonanzasatrangi.com",
    "Breakout": "https://breakout.com.pk",
    "Maria B.": "https://mariab.pk",
    "Edenrobe": "https://edenrobe.com",
    "Alkaram": "https://www.alkaramstudio.com",
}
SALEISH = re.compile(r"sale|off|discount|clearance|flat|upto|deal|%|percent|loose|formals?-", re.I)
JUNK = re.compile(r"copy|old|ghost|test|draft|hello2026", re.I)

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130.0 Safari/537.36",
    "Accept": "application/json",
})


def get(url, params=None):
    for attempt in range(5):
        r = s.get(url, params=params, timeout=40)
        if r.status_code == 429:
            time.sleep(10 * (attempt + 1))
            continue
        return r
    return r


def collections(base):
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


for brand, base in BRANDS.items():
    print("=" * 70)
    print(brand, base)
    try:
        cols = collections(base)
    except Exception as e:  # noqa: BLE001
        print("  collections.json fail:", e)
        continue
    cand = [c for c in cols if SALEISH.search(c.get("handle", "") + " " + c.get("title", ""))]
    print(f"  kul collections: {len(cols)} | sale-jaisi: {len(cand)}")
    data = {}
    for c in cand:
        h = c["handle"]
        try:
            prods = products_of(base, h)
        except Exception as e:  # noqa: BLE001
            print(f"  {h}: fail {e}")
            continue
        ids = {str(p["id"]) for p in prods if discounted(p)}
        data[h] = (c.get("title", ""), len(prods), ids)
        time.sleep(0.3)

    print("\n  --- har collection: handle | title | products | discount wale ---")
    for h, (t, n, ids) in sorted(data.items(), key=lambda kv: -len(kv[1][2])):
        flag = "  [JUNK?]" if JUNK.search(h + " " + t) else ""
        print(f"  {h:46} | {t[:34]:34} | {n:5} | {len(ids):5}{flag}")

    allids = set().union(*[v[2] for v in data.values()]) if data else set()
    print(f"\n  UNION (sab sale-jaisi): {len(allids)} discount wale products")

    print("  --- greedy: kam se kam collections jo sab cover karein (JUNK chhod kar) ---")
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
    for h, gain in chosen:
        print(f"   + {h:46} naye: {gain}")
    print(f"  covered {len(covered)} / union {len(allids)}")
