"""One-time: local JSON files -> Neon. Default = dry run. Use --apply to write."""
import json
import os
import sys
from collections import Counter
from datetime import datetime

from psycopg.types.json import Jsonb

import db

APPLY = "--apply" in sys.argv
SOURCES = [
    "furor_products.json", "sapphire_products.json", "khaadi_products.json",
    "outfitters_products.json", "lama_products.json", "ethnc_products.json",
    "lulusar_products.json", "maryum_maria_products.json",
    "gulahmed_products.json", "generation_products.json", "limelight_products.json",
]
TRACK_FIELDS = {"status", "first_seen", "last_seen", "missing_runs", "removed_at", "source_file"}


def ts(v):
    if not v or not isinstance(v, str):
        return None
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None


def load(name):
    if not os.path.exists(name):
        return None
    with open(name) as f:
        return json.load(f)


def url_of(p):
    return p.get("product_url") or p.get("url") or p.get("link")


rows = {}
for fn in SOURCES:
    d = load(fn)
    if d is None:
        print("MISSING:", fn)
        continue
    items = d if isinstance(d, list) else d.get("products", [])
    file_brand = d.get("brand") if isinstance(d, dict) else None
    for p in items:
        if not isinstance(p, dict):
            continue
        brand, url = p.get("brand") or file_brand, url_of(p)
        if brand and url:
            rows[(brand, url)] = {"data": p, "source_file": fn}

sale = load("sale_products.json") or {}
for p in sale.get("products", []):
    if isinstance(p, dict) and p.get("brand") and url_of(p):
        rows.setdefault((p["brand"], url_of(p)), {"data": p, "source_file": "sale_products.json"})

state = load("products_state.json") or {}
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

runs = load("run_history.json") or []
kv = {
    "scheduler_state": load("scheduler_state.json"),
    "discovered_sales": load("discovered_sales.json"),
    "changes": {"items": load("changes.json") or []},
    "products_state_meta": {"updated_at": state.get("updated_at")},
}

print("MODE:", "APPLY (database mein likh raha hoon)" if APPLY else "DRY RUN (kuch likha nahi ja raha)")
print("products total:", len(product_rows))
print("  status:", dict(Counter(r[4] for r in product_rows)))
print("  brand :", dict(Counter(r[0] for r in product_rows)))
print("runs:", len(runs), "| kv_state keys:", [k for k, v in kv.items() if v is not None])

if APPLY:
    with db.connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO products
                   (brand, product_url, data, source_file, status, first_seen, last_seen, missing_runs, removed_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (brand, product_url) DO UPDATE SET
                     data=EXCLUDED.data, source_file=EXCLUDED.source_file, status=EXCLUDED.status,
                     first_seen=EXCLUDED.first_seen, last_seen=EXCLUDED.last_seen,
                     missing_runs=EXCLUDED.missing_runs, removed_at=EXCLUDED.removed_at, updated_at=now()""",
                product_rows,
            )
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
                [(k, Jsonb(v)) for k, v in kv.items() if v is not None],
            )
        conn.commit()
        print("DB ke andar ab:")
        for q in ("select status, count(*) from products group by status",
                  "select count(*) from runs", "select count(*) from kv_state"):
            print("  ", conn.execute(q).fetchall())
