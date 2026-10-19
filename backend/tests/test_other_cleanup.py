try:
    from backend.category_rules import RULE_GROUPS, apply_category_rules
except ImportError:  # pragma: no cover
    from category_rules import RULE_GROUPS, apply_category_rules


def shown(title):
    # Khaadi ke asli products: scraper khud category "Other" likhta hai
    item = {
        "title": title,
        "brand": "Khaadi",
        "gender": "Women",
        "category": "Other",
        "product_type": "Other",
    }
    return apply_category_rules([item])[0]["category"]


def test_other_items_go_to_their_own_category():
    assert shown("Cambric Pants") == "Pants"
    assert shown("Solid Cotton Shalwar") == "Shalwar"
    assert shown("Viscose Crepe Trousers") == "Trousers"
    assert shown("Solid Cotton Dupatta") == "Dupatta"


def test_tunic_and_blouse_go_to_ready_to_wear():
    assert shown("Black Crinkle Tunic") == "Ready To Wear"
    assert shown("Short V-Neck Blouse") == "Ready To Wear"


def test_unknown_item_stays_other():
    assert shown("Urban Grove") == "Other"


def test_trousers_filter_is_exact():
    assert "trousers" in {name.lower() for name in RULE_GROUPS}


def test_bottoms_go_to_trousers():
    assert shown("Floral Lace Bottoms") == "Trousers"
