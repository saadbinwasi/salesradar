"""Runner <-> Neon sync (used when DB_SYNC=1, e.g. on GitHub Actions).

restore_from_db(): DB -> local JSON files, before a run (a fresh machine has no history).
sync_to_db()     : local JSON files -> DB, after a run.
DATA_DIR env var overrides the folder (default: the folder of this file).
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from psycopg.types.json import Jsonb

import db

DATA_DIR = Path(os.environ.get("DATA_DIR") or Path(__file__).resolve().parent)
SOURCES = [
    "furor_products.json", "sapphire_products.json", "khaadi_products.json",
    "outfitters_products.json", "lama_products.json", "ethnc_products.json",
    "lulusar_products.json", "maryum_maria_products.json",
    "gulahmed_products.json", "generation_products.json", "limelight_products.json", "sowears_products.json",
    "junaidjamshed_products.json", "image_products.json", "cocoon_products.json",
    "bonanza_satrangi_products.json", "breakout_products.json", "mariab_products.json", "edenrobe_products.json", "alkaram_products.json",
    "sanasafinaz_products.json", "beechtree_products.json", "diners_products.json", "amiradnan_products.json", "thehijabcompany_products.json",
]
TRACK_FIELDS = {"status", "first_seen", "last_seen", "missing_runs", "removed_at", "source_file"}
MIN_KEEP_RATIO = 0.5


def ts(value):
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _iso(value):
    return value.isoformat() if value else None


def _load(name):
    path = DATA_DIR / name
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _write(name, data):
    (DATA_DIR / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _kv(conn, key):
    row = conn.execute("SELECT value FROM kv_state WHERE key = %s", (key,)).fetchone()
    return row[0] if row else None


def _url_of(p):
    return p.get("product_url") or p.get("url") or p.get("link")


def restore_from_db():
    with db.connect() as conn:
        total = conn.execute("SELECT count(*) FROM products").fetchone()[0]
        if total == 0:
            print("[db_sync] DB khali hai, restore ke liye kuch nahi.", flush=True)
            return

        by_file = {}
        rows = conn.execute(
            "SELECT source_file, data FROM products "
            "WHERE status = 'active' AND source_file = ANY(%s)", (SOURCES,)
        ).fetchall()
        for src, data in rows:
            by_file.setdefault(src, []).append(data)
        for name, items in by_file.items():
            _write(name, {"products": items})

        items = {}
        rows = conn.execute(
            "SELECT brand, product_url, data, source_file, status, first_seen, "
            "last_seen, missing_runs, removed_at FROM products"
        ).fetchall()
        for brand, url, data, src, status, first, last, missing, removed in rows:
            item = dict(data) if isinstance(data, dict) else {}
            item.update({"brand": brand, "product_url": url, "status": status})
            for k, v in (("source_file", src), ("first_seen", _iso(first)),
                         ("last_seen", _iso(last)), ("missing_runs", missing),
                         ("removed_at", _iso(removed))):
                if v is not None:
                    item[k] = v
            items[f"{brand}|{url}"] = item
        meta = _kv(conn, "products_state_meta") or {}
        _write("products_state.json", {"updated_at": meta.get("updated_at"), "products": items})

        runs = [r[0] for r in conn.execute(
            "SELECT data FROM runs ORDER BY started_at DESC NULLS LAST, run_id DESC LIMIT 100"
        ).fetchall()]
        _write("run_history.json", runs)

        for key, fname in (("scheduler_state", "scheduler_state.json"),
                           ("discovered_sales", "discovered_sales.json")):
            value = _kv(conn, key)
            if value is not None:
                _write(fname, value)
        changes = _kv(conn, "changes")
        if isinstance(changes, dict):
            _write("changes.json", changes.get("items", []))

    print(
        "[db_sync] restore OK: "
        + ", ".join(f"{n}={len(v)}" for n, v in sorted(by_file.items()))
        + f" | state={len(items)} | runs={len(runs)}",
        flush=True,
    )


def _collect():
    rows = {}
    for fn in SOURCES:
        d = _load(fn)
        if d is None:
            continue
        items = d if isinstance(d, list) else d.get("products", [])
        file_brand = d.get("brand") if isinstance(d, dict) else None
        for p in items:
            if not isinstance(p, dict):
                continue
            brand, url = p.get("brand") or file_brand, _url_of(p)
            if brand and url:
                rows[(brand, url)] = {"data": p, "source_file": fn}

    sale = _load("sale_products.json") or {}
    for p in sale.get("products", []):
        if isinstance(p, dict) and p.get("brand") and _url_of(p):
            rows.setdefault((p["brand"], _url_of(p)),
                            {"data": p, "source_file": "sale_products.json"})

    state = _load("products_state.json") or {}
    for key, e in (state.get("products") or {}).items():
        brand, _, url = key.partition("|")
        r = rows.get((brand, url))
        if r is None:
            extra = {k: v for k, v in e.items() if k not in TRACK_FIELDS}
            r = rows[(brand, url)] = {
                "data": extra or {"brand": brand, "product_url": url},
                "source_file": e.get("source_file"),
            }
        r["state"] = e

    product_rows = []
    for (brand, url), r in rows.items():
        s = r.get("state", {})
        product_rows.append((
            brand, url, Jsonb(r["data"]), s.get("source_file") or r["source_file"],
            s.get("status", "active"), ts(s.get("first_seen")), ts(s.get("last_seen")),
            int(s.get("missing_runs") or 0), ts(s.get("removed_at")),
        ))

    runs = _load("run_history.json") or []
    kv = {
        "scheduler_state": _load("scheduler_state.json"),
        "discovered_sales": _load("discovered_sales.json"),
        "changes": {"items": _load("changes.json") or []},
        "products_state_meta": {"updated_at": state.get("updated_at")},
    }
    # Coverage reports (official site vs hamari site): GitHub Actions ki files
    # mit jati hain, is liye kv_state mein bhi rakhte hain.
    for path in sorted(DATA_DIR.glob("coverage_*.json")):
        report = _load(path.name)
        if isinstance(report, dict):
            kv[path.stem] = report
    return product_rows, runs, kv


def sync_to_db(dry_run=False, brands=None):
    """Write local data to Neon. With brands (or env SYNC_ONLY_BRANDS=Khaadi,...)
    only those brands' rows are written/deleted and kv_state is left alone."""
    product_rows, runs, kv = _collect()
    if brands is None:
        import os as _os
        brands = [b for b in _os.environ.get("SYNC_ONLY_BRANDS", "").split(",") if b.strip()] or None
    scoped = brands is not None
    skip = []
    if not scoped:
        import os as _os2
        skip = sorted({b.strip().lower() for b in _os2.environ.get("SYNC_SKIP_BRANDS", "").split(",") if b.strip()})
        if skip:
            product_rows = [r for r in product_rows if str(r[0]).lower() not in skip]
            print(f"[db_sync] in brands ko nahi chhuenge: {skip}", flush=True)
    if scoped:
        brands = sorted({str(b).strip().lower() for b in brands if str(b).strip()})
        product_rows = [r for r in product_rows if str(r[0]).lower() in brands]
        print(f"[db_sync] scoped sync, sirf ye brands: {brands}", flush=True)
    if not product_rows:
        raise RuntimeError("sync roka: local data mein koi product nahi mila")

    with db.connect() as conn:
        if scoped:
            old_keys = set(conn.execute(
                "SELECT brand, product_url FROM products WHERE lower(brand) = ANY(%s)", (brands,)
            ).fetchall())
        else:
            if skip:
                old_keys = set(conn.execute(
                    "SELECT brand, product_url FROM products WHERE NOT (lower(brand) = ANY(%s))", (skip,)
                ).fetchall())
            else:
                old_keys = set(conn.execute("SELECT brand, product_url FROM products").fetchall())
        new_keys = {(r[0], r[1]) for r in product_rows}

        if old_keys and len(new_keys) < len(old_keys) * MIN_KEEP_RATIO:
            raise RuntimeError(
                f"sync roka: local mein {len(new_keys)} products, DB mein {len(old_keys)}. "
                "Data shayad adhura hai."
            )

        print(
            f"[db_sync] upsert={len(new_keys)} (naye={len(new_keys - old_keys)}) "
            f"| delete={len(old_keys - new_keys)} | runs={len(runs)}",
            flush=True,
        )
        if dry_run:
            print("[db_sync] dry-run: kuch likha nahi gaya.", flush=True)
            return

        stamp = datetime.now(timezone.utc)
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO products
                   (brand, product_url, data, source_file, status, first_seen, last_seen,
                    missing_runs, removed_at, updated_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (brand, product_url) DO UPDATE SET
                     data=EXCLUDED.data, source_file=EXCLUDED.source_file, status=EXCLUDED.status,
                     first_seen=EXCLUDED.first_seen, last_seen=EXCLUDED.last_seen,
                     missing_runs=EXCLUDED.missing_runs, removed_at=EXCLUDED.removed_at,
                     updated_at=EXCLUDED.updated_at""",
                [r + (stamp,) for r in product_rows],
            )
            if scoped:
                cur.execute(
                    "DELETE FROM products WHERE lower(brand) = ANY(%s) AND updated_at < %s",
                    (brands, stamp),
                )
            else:
                if skip:
                    cur.execute(
                        "DELETE FROM products WHERE NOT (lower(brand) = ANY(%s)) AND updated_at < %s",
                        (skip, stamp),
                    )
                else:
                    cur.execute("DELETE FROM products WHERE updated_at < %s", (stamp,))
            cur.executemany(
                """INSERT INTO runs (run_id, started_at, finished_at, status, data)
                   VALUES (%s,%s,%s,%s,%s)
                   ON CONFLICT (run_id) DO UPDATE SET
                     started_at=EXCLUDED.started_at, finished_at=EXCLUDED.finished_at,
                     status=EXCLUDED.status, data=EXCLUDED.data""",
                [(r.get("run_id"), ts(r.get("started_at")), ts(r.get("finished_at")),
                  r.get("overall"), Jsonb(r)) for r in runs if r.get("run_id")],
            )
            cur.executemany(
                """INSERT INTO kv_state (key, value) VALUES (%s,%s)
                   ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_at=now()""",
                [(k, Jsonb(v)) for k, v in kv.items() if v is not None and not scoped],
            )
        conn.commit()
    print("[db_sync] sync OK", flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "restore":
        restore_from_db()
    elif cmd == "sync":
        sync_to_db(dry_run="--dry-run" in sys.argv)
    else:
        print("usage: python db_sync.py restore | sync [--dry-run]")
