"""Probe 8: Sana Safinaz ke 'sirf code' wale titles (SS24ESE227P2T, FW25SGE620P3, ...).
Har product ka link, type, tags, price, description ka tukra, sizes. Taake dekh kar tay ho
ke ye asal mein kya hain (unstitched, stitched, shoes, ya kuch aur). Sirf parhta hai."""
import html
import re
import time

import requests

BASE = "https://www.sanasafinaz.com"
COLLECTION = "sale"
CODE_TITLE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_./]*(\s*\(KIDS\))?$", re.I)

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


def tag_list(p):
    t = p.get("tags") or []
    if isinstance(t, str):
        t = [x.strip() for x in t.split(",")]
    return [str(x) for x in t]


def is_code_title(title):
    title = (title or "").strip()
    return bool(CODE_TITLE.match(title)) and any(c.isdigit() for c in title)


def plain(text, n=140):
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))
    return re.sub(r"\s+", " ", text).strip()[:n]


def fetch_all():
    items = []
    for page in range(1, 26):
        r = get(f"{BASE}/collections/{COLLECTION}/products.json", {"limit": 250, "page": page})
        if r.status_code != 200:
            break
        batch = r.json().get("products", [])
        items += batch
        if len(batch) < 250:
            break
        time.sleep(0.4)
    return items


def describe(p):
    v = (p.get("variants") or [{}])[0]
    opts = "; ".join(
        f"{o.get('name')}={','.join(map(str, (o.get('values') or [])[:4]))}" for o in (p.get("options") or [])[:2]
    )
    img = ((p.get("images") or [{}])[0]).get("src", "")
    return [
        f"  - {p.get('title')}",
        f"      link : {BASE}/products/{p.get('handle')}",
        f"      type : {p.get('product_type') or '-'} | vendor: {p.get('vendor') or '-'} | price: {v.get('price')} (was {v.get('compare_at_price')})",
        f"      tags : {', '.join(tag_list(p)[:14])}",
        f"      opts : {opts or '-'}",
        f"      desc : {plain(p.get('body_html')) or '-'}",
        f"      img  : {img}",
    ]


def report(items):
    code = [p for p in items if is_code_title(p.get("title"))]
    print(f"  discount wale: {len(items)} | sirf-code titles: {len(code)}")
    groups = {}
    for p in code:
        tags = {t.lower() for t in tag_list(p)}
        if "home" in tags:
            key = "HOME tag"
        elif "kids" in tags or "(kids)" in (p.get("title") or "").lower():
            key = "KIDS"
        elif any("unstitched" in t or t.startswith("fabric") for t in tags) or "fabric" in (p.get("product_type") or "").lower():
            key = "unstitched/fabric ka ishara (tags/type)"
        elif any(w in " ".join(tags) for w in ("shoe", "footwear", "sandal", "heel", "flat")):
            key = "shoes ka ishara"
        else:
            key = "koi ishara nahi"
        groups.setdefault(key, []).append(p)
    for key, ps in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        print(f"\n  ##### {key}  ({len(ps)})")
        for p in ps:
            print("\n".join(describe(p)))


if __name__ == "__main__":
    print("=" * 70)
    print("Sana Safinaz", BASE, COLLECTION)
    report([p for p in fetch_all() if discounted(p)])
