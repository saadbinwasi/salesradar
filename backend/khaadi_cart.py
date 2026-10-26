"""Khaadi: map (product url, size) -> numeric variant id for the add-to-cart chain."""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import List
from urllib.parse import urlencode, urlparse

import requests
from fastapi import APIRouter, HTTPException, Query

router = APIRouter()

VARIATION_PATH = "/on/demandware.store/Sites-Khaadi_PK-Site/en_PK/Product-Variation"
SIZE_ALIASES = {"XS": "0XS", "S": "00S", "M": "00M", "L": "00L", "XL": "0XL"}
CACHE_TTL = 600
MAX_ITEMS = 12
_cache = {}
_lock = threading.Lock()


def is_khaadi(url):
    host = (urlparse(str(url or "")).hostname or "").lower()
    return host == "khaadi.com" or host.endswith(".khaadi.com")


def variation_parts(product_url):
    parsed = urlparse(str(product_url or ""))
    file = parsed.path.rsplit("/", 1)[-1]
    if not file.endswith(".html"):
        return None
    master = file[:-5]
    if "_" not in master:
        return None
    base, color = master.rsplit("_", 1)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    return origin, master, f"{base}__{color}", color


def size_candidates(size):
    raw = str(size or "").strip()
    out = []
    padded = raw.zfill(3) if raw.isdigit() else None
    for candidate in (raw, SIZE_ALIASES.get(raw.upper()), padded, "MULTI" if not raw else None):
        if candidate and candidate not in out:
            out.append(candidate)
    return out


def _fetch_json(url):
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
            timeout=15,
        )
        if response.status_code != 200:
            return None
        return response.json()
    except (requests.RequestException, ValueError):
        return None


def _size_info(product):
    """(valid size values, selected size) from a Product-Variation product."""
    for attr in product.get("variationAttributes") or []:
        if attr.get("attributeId") == "size" or attr.get("id") == "size":
            values = attr.get("values") or []
            valid = {str(v.get("value") or v.get("id") or "").upper() for v in values}
            selected = None
            for v in values:
                if v.get("selected"):
                    selected = str(v.get("value") or v.get("id") or "").upper()
            return valid, selected
    return set(), None


def _lookup_uncached(product_url, size):
    parts = variation_parts(product_url)
    if not parts or not is_khaadi(product_url):
        return None
    origin, master, key, color = parts
    for candidate in size_candidates(size):
        query = urlencode(
            {
                f"dwvar_{key}_color": color,
                f"dwvar_{key}_size": candidate,
                "pid": master,
                "quantity": "1",
                "fromSizeSwatch": "true",
            }
        )
        data = _fetch_json(f"{origin}{VARIATION_PATH}?{query}")
        product = (data or {}).get("product") or {}
        pid = str(product.get("id") or "")
        if not pid.isdigit() or product.get("available") is False:
            continue
        valid, selected = _size_info(product)
        wanted = candidate.upper()
        if wanted not in valid:
            continue
        if selected is not None and selected != wanted:
            continue
        return pid
    return None


def lookup(product_url, size):
    cache_key = (str(product_url).split("?")[0], str(size or ""))
    now = time.time()
    with _lock:
        hit = _cache.get(cache_key)
    if hit and now - hit[0] < CACHE_TTL:
        return hit[1]
    pid = _lookup_uncached(product_url, size)
    if pid:
        with _lock:
            _cache[cache_key] = (now, pid)
    return pid


@router.get("/api/khaadi-pids")
def khaadi_pids(u: List[str] = Query(default=[]), s: List[str] = Query(default=[])):
    if not u or len(u) > MAX_ITEMS:
        raise HTTPException(status_code=400, detail="bad items")
    if not all(is_khaadi(url) for url in u):
        raise HTTPException(status_code=400, detail="only khaadi urls")
    sizes = list(s) + [""] * (len(u) - len(s))
    with ThreadPoolExecutor(max_workers=3) as pool:
        pids = list(pool.map(lookup, u, sizes))
    return {"items": [{"pid": pid} for pid in pids]}
