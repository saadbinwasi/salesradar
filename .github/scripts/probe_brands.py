import re, time, requests

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
     "Accept": "application/json"}
HTML = {**H, "Accept": "text/html,application/xhtml+xml"}


def fetch(url, headers=H):
    r = None
    for _ in range(4):
        try:
            r = requests.get(url, headers=headers, timeout=30)
        except Exception as e:
            print("   ERR", type(e).__name__, url)
            time.sleep(5)
            continue
        if r.status_code == 429:
            time.sleep(min(int(r.headers.get("retry-after", "30") or 30), 65))
            continue
        break
    return r


def collection(base, handle, pages=10):
    out = {}
    for page in range(1, pages + 1):
        r = fetch(f"{base}/collections/{handle}/products.json?limit=250&page={page}")
        if r is None or r.status_code != 200:
            print("   HTTP", getattr(r, "status_code", None), handle)
            break
        items = r.json().get("products") or []
        if not items:
            break
        for p in items:
            out[p["id"]] = p
        time.sleep(1.2)
    return out


def text_of(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or ""))


def tags(p):
    t = p.get("tags") or []
    if isinstance(t, str):
        t = [x.strip() for x in t.split(",")]
    return [str(x).lower() for x in t]


print("=" * 70 + "\nPART A: Maria B. Loose Fabrics")
seen = {}
for h in ["flat-20", "flat-30", "flat-40"]:
    seen.update(collection("https://mariab.pk", h))
print("kul unique:", len(seen))
for wanted, n in (("Loose Fabrics", 16), ("Unstitched Lawn", 1), ("Stitched Lawn", 1)):
    rows = [p for p in seen.values() if (p.get("product_type") or "") == wanted]
    print(f"\n=== {wanted}: {len(rows)} products (pehle {n})")
    for p in rows[:n]:
        v = p.get("variants") or []
        print(f" * {p.get('title','')[:70]} | options={[o.get('name') for o in p.get('options', [])]} | variants={[x.get('title') for x in v][:3]}")
        print(f"     tags: {', '.join(tags(p)[:12])}")
        print(f"     body: {text_of(p.get('body_html'))[:320]}")

print("\n" + "=" * 70 + "\nPART B: Bonanza Fragrance gender (description ya page se)")
BASE = "https://bonanzasatrangi.com"
GEN = re.compile(r"gender[\s:\-]*([a-z]+)", re.I)
bz = collection(BASE, "azadi-sale-26-copy", pages=6)
frag = [p for p in bz.values() if (p.get("product_type") or "") == "Fragrance"]
print("Fragrance products:", len(frag))
counts = {"body": 0, "page": 0, "none": 0}
for p in frag:
    m = GEN.search(text_of(p.get("body_html")))
    src = "body"
    if not m:
        src = "page"
        r = fetch(f"{BASE}/products/{p['handle']}", HTML)
        m = GEN.search(text_of(r.text)) if r is not None and r.status_code == 200 else None
        time.sleep(1.2)
    if not m:
        src = "none"
    counts[src] += 1
    cue = [t for t in tags(p) if re.search(r"\b(him|her|men|women|ladies|unisex)\b", t)]
    print(f"  {p.get('title','')[:34]:34} | {src:4} | gender={m.group(1) if m else '-':8} | tag-cue={cue[:3]}")
print("\nginti (kahan se mila):", counts)
