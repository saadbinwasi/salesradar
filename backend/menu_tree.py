"""Menu tree: Men/Women/Kids -> categories -> (Ready To Wear ke) types.

Ginti list ke filter jaisi hi hoti hai (wahi matching rules), is liye menu ka
count aur click ke baad list ka total hamesha barabar rehte hain.
"""
from collections import Counter

GENDERS = (("men", "Men"), ("women", "Women"), ("kids", "Kids"))
RTW = "ready to wear"

# Menu ko chhota rakhne ke liye chhoti categories ek group ke andar aa jati hain.
# Abhi sirf Men ke liye. Group ka naam kisi asli category ka naam nahi hona chahiye.
# Ready To Wear aur Bags groups mein nahi jate (un ke apne children hain).
MENU_GROUPS = {
    "men": [
        ("Shirts & Tops", ["Shirts", "T-Shirts", "Polo", "Henley", "Tank Tops", "Tops", "Vest"]),
        ("Bottoms", ["Trousers", "Jeans", "Shorts", "Chinos", "Jorts", "Cargos"]),
        ("Winter & Layers", ["Sweaters", "Jackets", "Sweatshirts", "Hoodies", "Blazers", "Shackets"]),
        ("Shoes", ["Footwear", "Sneakers", "Boots", "Lace-ups", "Sandals", "Slides"]),
        ("Traditional", ["Men's Stitched", "Shalwar", "Waist Coat"]),
        ("Accessories & More", ["Fragrances", "Innerwear", "Accessories"]),
    ],
    "women": [
        ("Bottoms", ["Trousers", "Pants", "Jeans", "Culottes", "Shorts", "Skirts", "Chinos", "Jorts", "Slacks"]),
        ("Shirts & Tops", ["Shirts", "T-Shirts", "Blouses", "Tops", "Tunics", "Vest", "Tank Tops",
                           "Camisoles", "Polo", "Henley", "Sleeveless Bodysuits"]),
        ("Eastern", ["Dupatta", "Shalwar", "Gharara"]),
        ("Winter & Layers", ["Jackets", "Sweaters", "Hoodies", "Blazers", "Pullovers"]),
        ("Shoes", ["Footwear", "Slides", "Sandals", "Slingback", "Mini Heels", "Pumps", "Wedges",
                   "Stilettos", "Boots", "Kitten Heels"]),
        ("Accessories & More", ["Accessories", "Fragrances", "Sleepwear"]),
    ],
    "kids": [
        ("Shirts & Tops", ["Shirts", "T-Shirts", "Polo"]),
        ("Bottoms", ["Trousers", "Jeans", "Shorts", "Skirts"]),
        ("Eastern", ["Shalwar", "Modest Wear"]),
        ("Shoes", ["Footwear", "Sandals"]),
        ("Winter & Layers", ["Jackets", "Hoodies", "Sweaters", "Sweatshirts"]),
    ],
}

# (gender, group ka naam lowercase) -> us ke member categories. Products ka filter bhi yahi use karta hai.
MENU_GROUP_MEMBERS = {
    (gender_id, label.lower()): members
    for gender_id, specs in MENU_GROUPS.items()
    for label, members in specs
}


def _key(name):
    return str(name or "").strip().lower().replace("\u2019", "'")


def build_menu_tree(products, normalize_gender, normalize_category, rule_groups, rtw_type_of):
    exact_groups = {str(name).lower() for name in rule_groups}
    group_names = {str(name).lower(): str(name) for name in rule_groups}

    # har product ke liye: (product, gender, category lowercase, matching ke 3 fields)
    records = []
    spelling = {}
    for product in products:
        raw = str(product.get("category") or "").strip()
        low = raw.lower()
        records.append((
            product,
            normalize_gender(product.get("gender")),
            low,
            [
                normalize_category(product.get("category", "")),
                normalize_category(product.get("product_type", "")),
                normalize_category(product.get("title", "")),
            ],
        ))
        if raw:
            spelling.setdefault(low, Counter())[raw] += 1

    labels = {
        low: group_names.get(low) or counts.most_common(1)[0][0]
        for low, counts in spelling.items()
    }

    def make_matcher(name):
        wanted = str(name or "").strip().lower().replace("\u2019", "'")
        if wanted in exact_groups:
            return lambda record: record[2] == wanted
        target = normalize_category(name)

        def match(record):
            for candidate in record[3]:
                if candidate == target or (target and target in candidate):
                    return True
            return False

        return match

    genders = []
    for gender_id, gender_label in GENDERS:
        # Unisex products Men aur Women dono mein aate hain (Kids mein nahi).
        subset = [
            record for record in records
            if record[1] == gender_id or (record[1] == "unisex" and gender_id in ("men", "women"))
        ]
        categories = []
        for label in set(labels.values()):
            match = make_matcher(label)
            hits = [record for record in subset if match(record)]
            if not hits:
                continue
            node = {"name": label, "count": len(hits)}
            if label.lower() in (RTW, "bags") or (label.lower() == "modest wear" and gender_id != "kids"):
                types = Counter(rtw_type_of(record[0]) for record in hits)
                node["children"] = [
                    {"name": name, "count": count}
                    for name, count in sorted(
                        ((n, c) for n, c in types.items() if n),
                        key=lambda item: (-item[1], item[0]),
                    )
                ]
            categories.append(node)
        by_key = {_key(node["name"]): node for node in categories}
        for group_label, members in MENU_GROUPS.get(gender_id, []):
            present = [
                by_key[_key(member)]
                for member in members
                if _key(member) in by_key and "children" not in by_key[_key(member)]
            ]
            if len(present) < 2:
                continue  # ek hi member ho to group ka faida nahi
            matchers = [make_matcher(member) for member in members]
            group_hits = [record for record in subset if any(match(record) for match in matchers)]
            children = sorted(
                ({"name": node["name"], "count": node["count"], "as": "category"} for node in present),
                key=lambda child: (-child["count"], child["name"].lower()),
            )
            categories = [node for node in categories if not any(node is item for item in present)]
            categories.append({"name": group_label, "count": len(group_hits), "children": children})
        categories.sort(key=lambda node: (-node["count"], node["name"].lower()))
        genders.append({
            "id": gender_id,
            "label": gender_label,
            "count": len(subset),
            "categories": categories,
        })

    return {"total": len(records), "genders": genders}
