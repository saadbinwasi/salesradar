try:
    from backend import category_rules as cr
except ImportError:
    import category_rules as cr


def _p(title, category, product_type="", gender="men"):
    return {
        "title": title,
        "category": category,
        "product_type": product_type,
        "gender": gender,
        "brand": "X",
    }


def _cat(product):
    return cr.apply_category_rules([product])[0]["category"]


def test_tee_goes_to_tshirts():
    assert _cat(_p("Graphic Tee - 001", "Shirts")) == "T-Shirts"
    assert _cat(_p("Coconut Tree Graphic Tee", "Shirts")) == "T-Shirts"
    assert _cat(_p("Regular Fit Tees", "Shirts")) == "T-Shirts"


def test_tree_word_alone_is_not_a_tee():
    assert _cat(_p("Tree Print Oxford Shirt", "Shirts")) == "Shirts"


def test_polo_goes_to_polo():
    assert _cat(_p("Band Collar Signature Polo", "Shirts")) == "POLO"
    assert _cat(_p("Classic Piece", "Shirts", "Men Polo Shirts")) == "POLO"


def test_sweatshirt_goes_to_sweatshirts():
    assert _cat(_p("Crew Neck Sweatshirt", "Hoodies")) == "Sweatshirts"
    assert _cat(_p("Fleece Top", "Shirts", "SWEATSHIRTS")) == "Sweatshirts"


def test_hoodie_goes_to_hoodies():
    assert _cat(_p("Zip Hoodie", "Shirts")) == "Hoodies"


def test_plain_shirt_stays_shirt():
    assert _cat(_p("Oxford Button Down Shirt", "Shirts")) == "Shirts"


def test_women_are_untouched():
    assert _cat(_p("Basic Tee", "Shirts", gender="women")) == "Shirts"


def test_new_exact_groups_registered():
    names = {str(n).lower() for n in cr.RULE_GROUPS}
    for name in ("shirts", "t-shirts", "polo", "sweatshirts"):
        assert name in names
