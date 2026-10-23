"""Menu tree: Men/Women/Kids -> categories -> (Ready To Wear ke) types.

Ginti list ke filter jaisi hi hoti hai (wahi matching rules), is liye menu ka
count aur click ke baad list ka total hamesha barabar rehte hain.
"""
from collections import Counter

GENDERS = (("men", "Men"), ("women", "Women"), ("kids", "Kids"))
RTW = "ready to wear"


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
        subset = [record for record in records if record[1] == gender_id]
        categories = []
        for label in set(labels.values()):
            match = make_matcher(label)
            hits = [record for record in subset if match(record)]
            if not hits:
                continue
            node = {"name": label, "count": len(hits)}
            if label.lower() in (RTW, "bags"):
                types = Counter(rtw_type_of(record[0]) for record in hits)
                node["children"] = [
                    {"name": name, "count": count}
                    for name, count in sorted(
                        ((n, c) for n, c in types.items() if n),
                        key=lambda item: (-item[1], item[0]),
                    )
                ]
            categories.append(node)
        categories.sort(key=lambda node: (-node["count"], node["name"].lower()))
        genders.append({
            "id": gender_id,
            "label": gender_label,
            "count": len(subset),
            "categories": categories,
        })

    return {"total": len(records), "genders": genders}
