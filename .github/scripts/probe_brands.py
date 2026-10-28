import re, time, collections, requests

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
     "Accept": "application/json"}
TARGETS = {
    "Bonanza Satrangi": ("https://bonanzasatrangi.com", ["azadi-sale-26-copy"]),
    "Breakout": ("https://breakout.com.pk", ["upto-50-off-summer-sale-breakout-overall", "kids-sale"]),
    "Maria B.": ("https://mariab.pk", ["all-sale", "formals-sale-viewall"]),
    "Edenrobe": ("https://edenrobe.com", ["sale"]),
    "Alkaram": ("https://www.alkaramstudio.com", ["20-off", "25-off", "30-off", "40-off", "45-off", "50-off"]),
}


def get(url):
    for _ in range(4):
        try:
            r = requests.get(url, headers=H, timeout=30)
        except Exception as e:
            print("   ERR", url, type(e).__name__)
            time.sleep(5)
            continue
        if r.status_code == 429:
            wait = min(int(r.headers.get("retry-after", "30") or 30), 65)
            print(f"   429, {wait}s ruk raha hoon")
            time.sleep(wait)
            continue
        if r.status_code != 200:
            print("   HTTP", r.status_code, url)
            return None
        try:
            return r.json()
        except Exception:
            return None
    return None


def discounted(p):
    try:
        v = p.get("variants") or []
        return max(float(x.get("compare_at_price") or 0) for x in v) > min(float(x["price"]) for x in v)
    except Exception:
        return False


def fetch_all(base, handle):
    out, page = [], 1
    while page <= 30:
        d = get(f"{base}/collections/{handle}/products.json?limit=250&page={page}")
        items = (d or {}).get("products") or []
        if not items:
            break
        out += items
        page += 1
        time.sleep(1.2)
    return out


def tags_of(p):
    t = p.get("tags") or []
    if isinstance(t, str):
        t = [x.strip() for x in t.split(",")]
    return [str(x).lower() for x in t]


def gender_of(p):
    text = " ".join(tags_of(p)) + " " + str(p.get("product_type") or "").lower() + " " + str(p.get("vendor") or "").lower()
    if re.search(r"\b(kids?|girls?|boys?)\b", text):
        return "K"
    if re.search(r"\b(women|womens|woman|womenswear|womenwear)\b", text):
        return "W"
    if re.search(r"\b(men|mens|man|menswear)\b", text):
        return "M"
    return "?"


def body_of(p):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p.get("body_html") or ""))[:220]


def show(products, test, n, label, body=False):
    rows = [p for p in products if test(p)]
    print(f"\n  --- {label}: {len(rows)} products (pehle {n}) ---")
    for p in rows[:n]:
        print(f"   * {p.get('title','')[:70]} | type={p.get('product_type') or '-'} | vendor={p.get('vendor')} | G={gender_of(p)}")
        print(f"       tags: {', '.join(tags_of(p)[:10])}")
        if body:
            print(f"       body: {body_of(p)}")


def type_by_gender(products):
    c = collections.defaultdict(collections.Counter)
    ex = {}
    for p in products:
        t = p.get("product_type") or "-"
        c[t][gender_of(p)] += 1
        ex.setdefault(t, p.get("title", "")[:40])
    print("\n  type | Women | Men | Kids | ? | example")
    for t, g in sorted(c.items(), key=lambda kv: -sum(kv[1].values())):
        print(f"   {t[:26]:26} | W{g['W']:4} | M{g['M']:4} | K{g['K']:4} | ?{g['?']:4} | {ex[t]}")


for brand, (base, handles) in TARGETS.items():
    print("\n" + "=" * 70 + "\n" + brand)
    seen = {}
    for h in handles:
        for p in fetch_all(base, h):
            if discounted(p):
                seen[p["id"]] = p
    prods = list(seen.values())
    print(f"  UNIQUE discounted: {len(prods)}")
    ty = lambda p: (p.get("product_type") or "")

    if brand == "Breakout":
        type_by_gender(prods)
        show(prods, lambda p: ty(p).upper() in ("PERFUME", "PERFUMES"), 8, "Perfume titles")
        show(prods, lambda p: ty(p).upper() in ("CAP", "GLOVES", "SCARF", "SHAWL", "CAPE SHAWL"), 6, "Winter accessories")
    elif brand == "Maria B.":
        show(prods, lambda p: ty(p) == "Loose Fabrics", 16, "Loose Fabrics", body=True)
        show(prods, lambda p: ty(p) == "Perfume", 16, "Perfume")
        show(prods, lambda p: ty(p) == "Accessories", 16, "Accessories")
        show(prods, lambda p: ty(p) == "Jewelry", 8, "Jewelry")
    elif brand == "Bonanza Satrangi":
        show(prods, lambda p: ty(p) == "Fragrance", 35, "Fragrance")
        show(prods, lambda p: ty(p) == "Beauty", 8, "Beauty")
        show(prods, lambda p: ty(p) == "RTW Basic" and re.search(r"1 piece", p.get("title", ""), re.I), 6, "RTW Basic 1 Piece")
    elif brand == "Edenrobe":
        show(prods, lambda p: ty(p) == "Woman Bags", 5, "Woman Bags")
        show(prods, lambda p: ty(p) == "Woman Earrings", 4, "Woman Earrings")
        pol = collections.Counter(ty(p) for p in prods if "polo" in p.get("title", "").lower())
        print("\n  'polo' title wale products, type ke hisaab se:", dict(pol))
        show(prods, lambda p: ty(p) in ("Boys Shirts", "Boys Polo Shirts") and "polo" in p.get("title", "").lower(), 5, "Boys polo titles")
        show(prods, lambda p: ty(p) == "Men Polo Shirt", 4, "Men Polo Shirt")
    elif brand == "Alkaram":
        rts = [p for p in prods if p.get("title", "").upper().startswith("RTS")]
        print(f"  RTS: {len(rts)}")
        show(rts, lambda p: True, 5, "RTS sample", body=True)
        rtw = [p for p in prods if p.get("title", "").upper().startswith("RTW")]
        show(rtw, lambda p: True, 3, "RTW sample (muqabla ke liye)", body=True)
        g = collections.Counter(gender_of(p) for p in prods)
        print("\n  Alkaram gender (tags se):", dict(g))
        show(prods, lambda p: gender_of(p) == "?", 6, "Gender nahi mila")
