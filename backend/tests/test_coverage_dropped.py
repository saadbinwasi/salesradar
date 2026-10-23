import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import shopify_sale_scraper as m


def prod(pid, available, price, compare, title):
    return {
        "id": pid,
        "title": title,
        "handle": f"p{pid}",
        "product_type": "Shirts",
        "tags": [],
        "variants": [{
            "available": available,
            "price": str(price),
            "compare_at_price": str(compare) if compare else None,
        }],
    }


def test_dropped_reasons_from_full_catalog(tmp_path, monkeypatch):
    previous = {"products": [
        {"id": i, "title": f"T{i}", "product_url": f"https://x.test/products/p{i}"}
        for i in (1, 2, 3, 4)
    ]}
    (tmp_path / "old.json").write_text(json.dumps(previous), encoding="utf-8")

    catalog = [
        prod(1, False, 1000, 2000, "T1"),   # sold out
        prod(2, True, 1000, None, "T2"),    # discount ended
        prod(3, True, 800, 1000, "T3"),     # still discounted, not in sale pages
    ]                                       # 4 is missing: removed by brand
    monkeypatch.setattr(m, "BASE_DIR", tmp_path)
    monkeypatch.setattr(m, "fetch_collection", lambda brand, base, handle: catalog if handle == "all" else None)

    config = {"output_file": "old.json", "collections": ["sale"], "base_url": "https://x.test"}
    raw = [(prod(9, True, 500, 1000, "Now on sale"), "sale")]

    report = m.build_and_save_coverage("Gul Ahmed", config, raw)

    reasons = {d["title"]: d["reason"] for d in report["dropped"]}
    assert reasons == {
        "T1": "sold_out",
        "T2": "discount_ended",
        "T3": "left_sale_collections",
        "T4": "deleted_by_brand",
    }
