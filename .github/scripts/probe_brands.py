"""Probe 7: 5 candidate brands - har gender/type ke andar ASLI product titles.
Sirf wahi sale collections jo probe 6 ne chuni thin. Sirf discount wale (available) products.
Sirf parhta hai. Kuch badalta nahi."""
import collections
import re
import time

import requests

PLAN = {
    "Sana Safinaz": ("https://www.sanasafinaz.com", ["sale"]),
    "Beechtree": ("https://beechtree.pk", ["summer-sale", "flat-50-off", "kids-sale"]),
    "Diners": ("https://diners.com.pk", ["winter-clearance-sale"]),
    "Amir Adnan": ("https://amiradnan.com", ["sale", "clearance-sale", "green-tag-sale", "bundle-sale"]),
    "The Hijab Company": ("https://thehijabcompany.pk", ["on-sale"]),
}
MAX_TITLES = 14  # har group mein itne titles chhapte hain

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


def has_tag(p, name):
    return name.lower() in {t.lower() for t in tag_list(p)}


def ptype(p):
    return (p.get("product_type") or "").strip()


# --- gender (brand ke hisaab se) ---
def gender_of(brand, p):
    t = ptype(p).upper()
    vendor = (p.get("vendor") or "").strip()
    if brand == "Beechtree":
        return "KIDS" if t.startswith("BTK-") else "WOMEN"
    if brand == "Sana Safinaz":
        if has_tag(p, "Home"):
            return "HOME (discard?)"
        return "KIDS" if has_tag(p, "Kids") else "WOMEN"
    if brand == "Diners":
        return {
            "D Man": "MEN",
            "Sohaye": "WOMEN",
            "D-Juniors Boys": "KIDS (boys)",
            "D-Juniors Girls": "KIDS (girls)",
            "French Emporio": "FRENCH EMPORIO (gender ?)",
        }.get(vendor, f"VENDOR {vendor}")
    if brand == "Amir Adnan":
        return "MEN"
    return "WOMEN"


# --- bucket: type khali ho to title/tags se andaza ---
KEYS = [
    ("Sherwani", r"sherwani"),
    ("Waistcoat", r"waistcoat"),
    ("Jacket/Coat", r"jacket|coat|blazer"),
    ("Sweater/Winter", r"sweater|cardigan|hoodie|sweatshirt"),
    ("T-Shirt/Polo", r"t-?shirt|tshirt|polo|jersey"),
    ("Shoes/Sandals", r"shoe|sandal|slipper|khussa|peshawari|loafer|footwear|moccasin"),
    ("Wallet/Belt/Accessory", r"wallet|belt|cap\b|shawl|stole|scarf|cufflink|tie\b|dupatta"),
    ("Unstitched", r"unstitched|fabric"),
    ("Kurta/Kameez Shalwar", r"kurta|kameez|shalwar|kurti"),
    ("Trouser/Bottom", r"trouser|pant|bottom|culotte|jeans|lower|tight|capri"),
    ("Shirt/Top", r"shirt|top|tee|blouse|tunic"),
    ("Dress/Suit", r"dress|suit|2 ?piece|3 ?piece|2pc|3pc|co-?ord"),
]


def bucket_of(p):
    t = ptype(p)
    if t and t.upper() not in ("TRUE", "-"):
        return t
    title = (p.get("title") or "").lower()
    for name, pat in KEYS:  # pehle sirf title (tags aapas mein mile hote hain)
        if re.search(pat, title):
            return f"(title-andaza) {name}"
    tags = " ".join(tag_list(p)).lower()
    for name, pat in KEYS:
        if re.search(pat, tags):
            return f"(tag-andaza) {name}"
    return "(andaza nahi) Other"


def report(brand, items):
    groups = collections.defaultdict(list)
    for p in items:
        groups[(gender_of(brand, p), bucket_of(p))].append((p.get("title") or "").strip())
    by_gender = collections.defaultdict(list)
    for (g, b), titles in groups.items():
        by_gender[g].append((b, titles))
    for g in sorted(by_gender, key=lambda x: -sum(len(t) for _, t in by_gender[x])):
        total = sum(len(t) for _, t in by_gender[g])
        print(f"\n  ##### {g}  ({total})")
        for b, titles in sorted(by_gender[g], key=lambda x: -len(x[1])):
            print(f"\n   [{g}] {b}  ({len(titles)})")
            seen = []
            for t in titles:
                if t not in seen:
                    seen.append(t)
                if len(seen) >= MAX_TITLES:
                    break
            for t in seen:
                print(f"      - {t[:80]}")
            if len(titles) > len(seen):
                print(f"      ... +{len(titles) - len(seen)} aur")


if __name__ == "__main__":
    for brand, (base, handles) in PLAN.items():
        print("=" * 70)
        print(brand, base)
        by_id = {}
        for h in handles:
            try:
                for p in products_of(base, h):
                    if discounted(p):
                        by_id[p["id"]] = p
            except Exception as e:  # noqa: BLE001
                print(f"  {h}: fail {type(e).__name__}: {str(e)[:90]}")
            time.sleep(0.3)
        print(f"  discount wale (collections {handles}): {len(by_id)}")
        report(brand, list(by_id.values()))
