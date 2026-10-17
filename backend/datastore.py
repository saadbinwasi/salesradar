"""Data access layer.

DATA_SOURCE=json (default): main.py reads the local JSON files as before.
DATA_SOURCE=db           : main.py reads Neon Postgres, with an in-memory cache.
"""
import os
import threading
import time

_lock = threading.Lock()
_cache = {}


def use_db():
    return os.environ.get("DATA_SOURCE", "json").strip().lower() == "db"


def _ttl(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return float(default)


def _cached(key, ttl, loader):
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
    try:
        value = loader()
    except Exception:
        if hit:
            return hit[1]  # stale data is better than an error page
        raise
    with _lock:
        _cache[key] = (time.time(), value)
    return value


def _query(sql, params=()):
    try:
        from . import db
    except ImportError:
        import db
    with db.connect() as conn:
        return conn.execute(sql, params).fetchall()


def _iso(value):
    return value.isoformat() if value else None


def _kv(key):
    rows = _query("SELECT value FROM kv_state WHERE key = %s", (key,))
    return rows[0][0] if rows else None


def _runs():
    rows = _query("SELECT data FROM runs ORDER BY started_at DESC NULLS LAST, run_id DESC")
    return [r[0] for r in rows]


def active_products():
    def load():
        rows = _query(
            "SELECT data FROM products WHERE status = 'active' ORDER BY brand, product_url"
        )
        return [r[0] for r in rows]

    return _cached("products", _ttl("DB_CACHE_TTL", 300), load)


def tracked_items():
    def load():
        rows = _query(
            "SELECT brand, product_url, data, source_file, status, first_seen, "
            "last_seen, missing_runs, removed_at FROM products"
        )
        out = {}
        for brand, url, data, src, status, first, last, missing, removed in rows:
            item = dict(data) if isinstance(data, dict) else {}
            item.update({
                "brand": brand,
                "product_url": url,
                "source_file": src,
                "status": status,
                "first_seen": _iso(first),
                "last_seen": _iso(last),
                "missing_runs": missing,
                "removed_at": _iso(removed),
            })
            out[f"{brand}|{url}"] = item
        return out

    return _cached("tracked", _ttl("DB_CACHE_TTL", 300), load)


def mapped_json(name):
    """Return (found, value) for a legacy JSON file name."""
    long_ttl = _ttl("DB_CACHE_TTL", 300)
    if name == "scheduler_state.json":
        value = _cached("kv:scheduler_state", _ttl("DB_STATE_TTL", 10), lambda: _kv("scheduler_state"))
    elif name == "discovered_sales.json":
        value = _cached("kv:discovered_sales", long_ttl, lambda: _kv("discovered_sales"))
    elif name == "changes.json":
        kv = _cached("kv:changes", long_ttl, lambda: _kv("changes"))
        value = kv.get("items") if isinstance(kv, dict) else None
    elif name == "run_history.json":
        value = _cached("runs", _ttl("DB_RUNS_TTL", 30), _runs)
    elif name == "products_state.json":
        meta = _cached("kv:products_state_meta", long_ttl, lambda: _kv("products_state_meta")) or {}
        value = {"updated_at": meta.get("updated_at"), "products": tracked_items()}
    elif name == "sale_products.json":
        items = active_products()
        value = {"generated_at": None, "total_products": len(items), "products": items}
    else:
        return False, None
    return (value is not None), value
