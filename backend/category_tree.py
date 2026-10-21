"""Admin Category Tree: brand -> scraper category -> website category.

Live products se ginti banata hai (database ya JSON, jo bhi get_live_products de).
Koi data badalta nahi, sirf dikhata hai.
"""

# Website par jo categories "theek" maani jati hain (baqi amber "NEW" dikhengi).
KNOWN_DISPLAY = {"modest wear", "dupatta", "culottes", "palazzo", "capri", "pajama", "shalwar", "pants", "tights", "leggings", "gharara", "sharara", 
    "women's unstitched", "men's unstitched", "ready to wear", "luxury wear",
    "footwear", "shirts", "trousers", "dresses", "jeans", "jackets",
    "t-shirts", "sweaters", "hoodies", "shorts", "skirts", "kurtas",
}
BAD_DISPLAY = {"", "other", "others", "uncategorised", "uncategorized",
               "fabric", "fabrics", "unknown"}

SAMPLES_PER_EDGE = 3


def display_state(name):
    key = str(name or "").strip().lower()
    if key in BAD_DISPLAY:
        return "bad"
    if key in KNOWN_DISPLAY:
        return "ok"
    return "new"


def build_category_tree(products):
    brands = {}
    displays = {}

    for product in products or []:
        brand = str(product.get("brand") or "Unknown").strip() or "Unknown"
        shown = str(product.get("category") or "").strip() or "Uncategorised"
        raw = (
            str(product.get("original_category") or product.get("category") or "").strip()
            or "Uncategorised"
        )

        entry = brands.setdefault(brand, {"brand": brand, "total": 0, "cats": {}})
        entry["total"] += 1

        cat = entry["cats"].setdefault(raw, {"raw": raw, "count": 0, "targets": {}})
        cat["count"] += 1

        target = cat["targets"].setdefault(
            shown, {"display": shown, "count": 0, "samples": []}
        )
        target["count"] += 1

        if len(target["samples"]) < SAMPLES_PER_EDGE:
            target["samples"].append({
                "title": product.get("title"),
                "price": product.get("price"),
                "gender": product.get("gender"),
                "image_url": product.get("image_url"),
                "product_url": product.get("product_url"),
            })

        disp = displays.setdefault(shown, {"name": shown, "count": 0})
        disp["count"] += 1

    brand_list = []
    for entry in brands.values():
        cats = []
        for cat in entry["cats"].values():
            targets = sorted(cat["targets"].values(), key=lambda t: -t["count"])
            for target in targets:
                target["state"] = display_state(target["display"])
            cats.append({
                "raw": cat["raw"],
                "count": cat["count"],
                "targets": targets,
            })
        cats.sort(key=lambda c: -c["count"])
        brand_list.append({"brand": entry["brand"], "total": entry["total"], "cats": cats})

    brand_list.sort(key=lambda b: -b["total"])

    display_list = []
    for disp in displays.values():
        disp["state"] = display_state(disp["name"])
        display_list.append(disp)
    display_list.sort(key=lambda d: -d["count"])

    return {
        "total_products": sum(b["total"] for b in brand_list),
        "brands": brand_list,
        "displays": display_list,
        "attention": {
            "new": sum(1 for d in display_list if d["state"] == "new"),
            "bad": sum(1 for d in display_list if d["state"] == "bad"),
        },
    }
