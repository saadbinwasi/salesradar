"""Product ki extra pictures (card kholne par).

Brand ka page us waqt live dekha jata hai jab user card kholta hai. Scraper aur
sale_products.json ko nahi chhuta, is liye data bhari nahi hota. Result cache hota hai.
"""
import html as html_lib
import json
import re
import threading
import time
from urllib.parse import urljoin, urlparse

import requests

MAX_IMAGES = 8
OK_TTL = 6 * 3600
FAIL_TTL = 300
CACHE_MAX = 2000
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

_cache = {}
_lock = threading.Lock()


def fetch_text(url, timeout=8):
    """Page ka text, ya None agar na khule."""
    try:
        response = requests.get(
            url,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
            timeout=timeout,
        )
    except requests.RequestException:
        return None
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


def page_images(page_url, text, first_image):
    """Khaadi/Sapphire: page mein is product ki hi images (naam `BASE_<number>.jpg`)."""
    name = urlparse(first_image or "").path.rsplit("/", 1)[-1]
    match = re.match(r"^(.+?)_\d+\.[A-Za-z]+$", name)
    if not match or not text:
        return []
    base = match.group(1)
    pattern = re.compile(
        rf"[^\"'\s<>(),\\]*/{re.escape(base)}_(\d+)\.(?:jpe?g|png|webp)[^\"'\s<>(),\\]*",
        re.IGNORECASE,
    )
    found = {}
    for hit in pattern.finditer(text.replace("\\/", "/")):
        number = int(hit.group(1))
        url = _absolute(hit.group(0), page_url)
        if not url or number in found:
            continue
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
