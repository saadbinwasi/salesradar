try:
    from backend.main import product_matches_group
    from backend.category_rules import apply_category_rules
except ImportError:
    from main import product_matches_group
    from category_rules import apply_category_rules


def shown(title, product_type="Ready To Wear"):
    return apply_category_rules([{
        "title": title, "category": "Ready To Wear",
        "product_type": product_type, "brand": "Sapphire",
    }])[0]


def test_rtw_filter_is_exact():
    assert product_matches_group(shown("3 Piece Suit"), "Ready To Wear")
    for title in ["Printed Jacquard Dupatta", "Cambric Cigarette Pants",
                  "Solid Cambric Culottes", "Cotton Shalwar"]:
        assert not product_matches_group(shown(title), "Ready To Wear")


def test_new_category_filters_find_them():
    assert product_matches_group(shown("Printed Jacquard Dupatta"), "Dupatta")
    assert product_matches_group(shown("Cambric Cigarette Pants"), "Pants")
    assert not product_matches_group(shown("3 Piece Suit with Dupatta"), "Dupatta")
