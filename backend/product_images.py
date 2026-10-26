"""Product ki extra pictures (card kholne par).

Brand ka page us waqt live dekha jata hai jab user card kholta hai. Scraper aur
sale_products.json ko nahi chhuta, is liye data bhari nahi hota. Result cache hota hai.
"""
import html as html_lib
import json
import re
import threading
import time
from urllib.parse import quote, urljoin, urlparse

import requests

MAX_IMAGES = 8
OK_TTL = 6 * 3600
FAIL_TTL = 60
CACHE_MAX = 2000
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

_cache = {}
_lock = threading.Lock()

GONE_TTL = 24 * 3600
_gone = {}


def _page_key(url):
    url = str(url or "").split("?")[0].rstrip("/")
    return url[:-3] if url.endswith(".js") else url


def mark_gone(url):
    """Brand ki site ne 404 diya: product hat chuka hai, list se chhupao."""
    with _lock:
        _gone[_page_key(url)] = time.time() + GONE_TTL


def drop_gone(products):
    """Jin products ka page 404 nikla unhein list se nikal do."""
    if not _gone:
        return products
    now = time.time()
    with _lock:
        for key in [k for k, until in _gone.items() if until <= now]:
            del _gone[key]
        dead = set(_gone)
    if not dead:
        return products
    return [p for p in products if _page_key(p.get("product_url")) not in dead]


def fetch_text(url, timeout=8):
    """Page ka text, ya None agar na khule."""
    response = None
    for attempt in range(2):
        try:
            response = requests.get(
                url,
                headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
                timeout=timeout,
            )
        except requests.RequestException:
            response = None
        else:
            if response.status_code != 429 and response.status_code < 500:
                break
        if attempt == 0:
            time.sleep(0.6)
    if response is None:
        return None
    if response.status_code == 404 and url.endswith(".js"):
        mark_gone(url)
    if response.status_code != 200:
        return None
    return response.text


def is_shopify_url(url):
    path = urlparse(url or "").path
    return "/products/" in path and not path.lower().endswith(".html")


def shopify_js_url(url):
    parts = urlparse(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path.rstrip('/')}.js"


def _absolute(url, base=None):
    url = html_lib.unescape(str(url or "").strip())
    if url.startswith("//"):
        url = "https:" + url
    elif base:
        url = urljoin(base, url)
    return url if url.startswith(("http://", "https://")) else None


def shopify_images(text):
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return []
    items = data.get("images") if isinstance(data, dict) else None
    out = []
    for item in items or []:
        src = item.get("src") if isinstance(item, dict) else item
        url = _absolute(src)
        if url:
            out.append(url)
    return out


def _clean(url):
    """Demandware (Khaadi/Sapphire): size wali query hata do, taake asli badi picture mile."""
    if url and "/dw/image/" in url:
        return url.split("?")[0]
    return url


_DELIMS = frozenset("\"'<>(),\\ \t\r\n")
_EXT = re.compile(r"\.(?:jpe?g|png|webp)", re.IGNORECASE)


def page_images(page_url, text, first_image):
    """Khaadi/Sapphire: page mein is product ki hi images (naam `BASE_<number>.jpg`).

    Seedhi text-search plus chhota scan: bari page par pichla regex bohat sust tha.
    """
    name = urlparse(first_image or "").path.rsplit("/", 1)[-1]
    match = re.match(r"^(.+?)_\d+\.[A-Za-z]+$", name)
    if not match or not text:
        return []
    text = text.replace("\\/", "/")
    size = len(text)
    needle = re.compile(re.escape("/" + match.group(1) + "_"), re.IGNORECASE)
    found = {}
    for hit in needle.finditer(text):
        start, i = hit.start(), hit.end()
        j = i
        while j < size and text[j].isdigit():
            j += 1
        ext = _EXT.match(text, j) if j > i else None
        if not ext:
            continue
        number = int(text[i:j])
        if number in found:
            continue
        end = ext.end()
        stop = end
        while stop < size and stop - end < 300 and text[stop] not in _DELIMS:
            stop += 1
        begin = start
        while begin > 0 and start - begin < 800 and text[begin - 1] not in _DELIMS:
            begin -= 1
        url = _absolute(text[begin:stop], page_url)
        if url:
            found[number] = _clean(url)
    return [found[n] for n in sorted(found)]


def _key(url):
    return urlparse(url).path.rsplit("/", 1)[-1].lower()


def _merge(first, extra):
    out, seen = [], set()
    for url in [_clean(u) for u in ([first] if first else []) + list(extra)]:
        key = _key(url)
        if key in seen:
            continue
        seen.add(key)
        out.append(url)
    return out[:MAX_IMAGES]


def get_gallery(product, fetch=None):
    """{"images": [...], "complete": bool}. Na khule to sirf product ki apni picture."""
    fetch = fetch or fetch_text
    url = product.get("product_url") or ""
    first = product.get("image_url") or ""
    key = (str(product.get("id")), url)
    now = time.time()

    with _lock:
        hit = _cache.get(key)
    if hit and hit[0] > now:
        return hit[1]

    extra = []
    try:
        if is_shopify_url(url):
            extra = shopify_images(fetch(shopify_js_url(url)))
        elif url.startswith(("http://", "https://")):
            extra = page_images(url, fetch(url), first)
    except Exception:
        extra = []

    result = {"images": _merge(first, extra), "complete": len(extra) > 0}
    with _lock:
        if len(_cache) >= CACHE_MAX:
            _cache.pop(next(iter(_cache)))
        _cache[key] = (now + (OK_TTL if extra else FAIL_TTL), result)
    return result



def pick_variant(text, size=None):
    """Shopify .js text se variant id: pehle wahi size jo scraper ne chuna, warna pehla available."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    variants = data.get("variants") if isinstance(data, dict) else None
    ok = [v for v in (variants or []) if isinstance(v, dict) and v.get("available") and v.get("id")]
    if not ok:
        return None
    want = str(size or "").strip().lower()
    for v in ok:
        if want and str(v.get("option1") or "").strip().lower() == want:
            return v["id"]
    return ok[0]["id"]


def origin_of(url):
    parts = urlparse(url or "")
    return f"{parts.scheme}://{parts.netloc}"


def cart_url(origin, variant_ids):
    return f"{origin}/cart/" + ",".join(f"{int(i)}:1" for i in variant_ids)



SAPPHIRE_SIZE_CODES = {"XS": "XSM", "S": "SML", "M": "MDM", "L": "LRG", "XL": "XLG"}
SAPPHIRE_SITE = "/on/demandware.store/Sites-Sapphire-Site/default/"


def is_sapphire_url(url):
    parts = urlparse(url or "")
    host = parts.netloc.lower()
    on_sapphire = host == "sapphireonline.pk" or host.endswith(".sapphireonline.pk")
    return on_sapphire and parts.path.lower().endswith(".html")


def sapphire_pid(url, size=None, sizes=None):
    """Sapphire ka cart pid: size wale (_999) products ke liye size code ke saath, baqi ke liye wahi id."""
    stem = urlparse(url).path.rsplit("/", 1)[-1][: -len(".html")]
    if not stem.endswith("_999"):
        return stem
    base = stem[: -len("_999")]
    usable = []
    for item in sizes or []:
        label = str(item.get("size")).strip().upper() if isinstance(item, dict) else ""
        if isinstance(item, dict) and item.get("available") and label in SAPPHIRE_SIZE_CODES:
            usable.append(label)
    want = str(size or "").strip().upper()
    choice = want if want in usable else (usable[0] if usable else None)
    if not choice:
        return None
    return f"{base}-{SAPPHIRE_SIZE_CODES[choice]}-999"


def sapphire_add_url(url, pid):
    return origin_of(url) + SAPPHIRE_SITE + "Cart-AddProduct?pid=" + quote(pid, safe="") + "&quantity=1"


def sapphire_cart_url(url):
    return origin_of(url) + SAPPHIRE_SITE + "Cart-Show"
