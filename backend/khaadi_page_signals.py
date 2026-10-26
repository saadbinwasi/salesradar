import argparse, json, os, random, re, sys, time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
try:
    from khaadi_scraper import HEADERS
except Exception:
    HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

PRODUCTS = ROOT / "khaadi_products.json"
CACHE_DIR = Path.home() / "salesradar_cache"
CACHE = CACHE_DIR / "khaadi_pages.json"
FLORAL = "https://pk.khaadi.com/floral-3-piece-set/2-26-108-F-A-VG_MULTI.html"


def load_cache():
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    return {}


def save_cache(cache):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, CACHE)


def signals(html):
    soup = BeautifulSoup(html, "html.parser")

    def text_of(selector, limit=400):
        el = soup.select_one(selector)
        return el.get_text(" ", strip=True)[:limit] if el else None

    meta = soup.select_one('meta[name="description"]')
    og = soup.select_one('meta[property="og:description"]')
    swatches = sorted({f"{e.get('data-attr')}={e.get('data-attr-value')}" for e in soup.select("[data-attr-value]")})

    selects = {}
    for sel in soup.select("select"):
        tag = (str(sel.get("id")) + str(sel.get("name")) + " ".join(sel.get("class", []))).lower()
        if "size" in tag or "variation" in tag:
            selects[tag[:40]] = [o.get_text(strip=True) for o in sel.select("option")][:20]

    ld = []
    for sc in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(sc.string or "")
        except Exception:
            continue
        for obj in (data if isinstance(data, list) else [data]):
            if isinstance(obj, dict) and obj.get("@type") == "Product":
                ld.append({"name": obj.get("name"), "description": str(obj.get("description"))[:300]})

    urls = [str(e.get("data-url")) for e in soup.select("[data-url]") if "ariation" in str(e.get("data-url"))]
    return {
        "h1": text_of("h1", 150),
        "breadcrumb": text_of(".breadcrumb, nav[aria-label*=readcrumb]", 200),
        "description": text_of('[class*="description"]'),
        "meta_description": (meta.get("content") or "")[:300] if meta else None,
        "og_description": (og.get("content") or "")[:300] if og else None,
        "ld_product": ld[:2],
        "swatches": swatches[:30],
        "size_selects": selects,
        "variation_urls": urls[:2],
        "size_guide": bool(re.search("size guide", html, re.I)),
        "select_size_prompt": bool(re.search("select a size", html, re.I)),
    }


def build_queue():
    d = json.loads(PRODUCTS.read_text(encoding="utf-8"))
    items = d if isinstance(d, list) else d.get("products", d)
    items = [p for p in items if p.get("brand") == "Khaadi" and p.get("category") != "Fragrances" and p.get("product_url")]
    queue = []

    def add(u):
        if u and u not in queue:
            queue.append(u)

    add(FLORAL)
    add(next((p["product_url"] for p in items if str(p.get("id")).startswith("T-")), None))
    for p in [p for p in items if p.get("category") == "Fabrics" and str(p.get("title")).lower().startswith("fabrics")][:2]:
        add(p["product_url"])
    for p in items:
        add(p["product_url"])
    return queue


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="sirf itne naye pages kholo (test)")
    args = ap.parse_args()

    cache = load_cache()
    queue = [u for u in build_queue() if cache.get(u, {}).get("status") != 200]
    if args.limit:
        queue = queue[: args.limit]
    print(f"Baqi pages: {len(queue)} | cache mein pehle se: {len(cache)} | file: {CACHE}")

    session = requests.Session()
    session.headers.update(HEADERS)
    fetched, errors = 0, 0

    try:
        for i, url in enumerate(queue, 1):
            try:
                r = session.get(url, timeout=30)
            except requests.RequestException as e:
                errors += 1
                print(f"[{i}/{len(queue)}] error: {e}")
                if errors >= 3:
                    print("3 baar lagataar error, ruk raha hoon.")
                    break
                time.sleep(20)
                continue
            errors = 0

            if r.status_code in (403, 429, 503):
                print(f"Khaadi ne rok diya (status {r.status_code}). Ruk raha hoon, jahan tak hua wo save hai.")
                save_cache(cache)
                sys.exit(2)
            if "pk.khaadi.com" not in r.url:
                print(f"Khaadi ne region badal diya ({r.url}). Ruk raha hoon.")
                save_cache(cache)
                sys.exit(3)

            entry = {"status": r.status_code}
            if r.status_code == 200:
                entry.update(signals(r.text))
            cache[url] = entry
            fetched += 1
            print(f"[{i}/{len(queue)}] {r.status_code} {entry.get('h1') or url[-40:]}")
            if args.limit:
                print("   ", json.dumps(entry, ensure_ascii=False)[:1100])

            if fetched % 10 == 0:
                save_cache(cache)
            time.sleep(random.uniform(5, 9))
            if fetched % 50 == 0:
                print("   (lamba break 45 second)")
                time.sleep(45)
    except KeyboardInterrupt:
        print("\nRok diya gaya, save kar raha hoon.")
    save_cache(cache)
    print(f"Done. Kul cache: {len(cache)} pages.")


if __name__ == "__main__":
    main()
