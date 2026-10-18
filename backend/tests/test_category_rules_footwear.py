from backend.category_rules import FOOTWEAR, RULE_GROUPS, apply_category_rules, display_category


def test_footwear_categories_are_merged():
    for raw in ("Women\u2019s Shoes", "Women's Shoes", "Moccasins", "Mules", "Block Heels", "Loafers", "MULES", "loafers"):
        for brand in ("LAMA", "Outfitters", "FUROR"):
            assert display_category({"brand": brand, "category": raw, "gender": "Women"}) == FOOTWEAR, (brand, raw)


def test_footwear_is_an_exact_rule_group():
    assert FOOTWEAR in RULE_GROUPS


def test_gender_and_original_category_are_kept():
    products = [
        {"brand": "LAMA", "category": "Moccasins", "gender": "Men", "title": "A"},
        {"brand": "LAMA", "category": "Block Heels", "gender": "Women", "title": "B"},
        {"brand": "LAMA", "category": "Women's Shoes", "gender": "Women", "title": "C"},
    ]
    out = apply_category_rules(products)
    assert [p["category"] for p in out] == [FOOTWEAR] * 3
    assert [p["gender"] for p in out] == ["Men", "Women", "Women"]
    assert [p["original_category"] for p in out] == ["Moccasins", "Block Heels", "Women's Shoes"]


def test_non_shoe_categories_untouched():
    for raw in ("T-Shirts", "Sleepwear", "Other"):
        assert display_category({"brand": "X", "category": raw}) == raw
