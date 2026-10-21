from backend import outfitters_scraper as o


def test_baggy_clothes_are_not_mistaken_for_bags():
    assert o.get_category("Baggy Fit Jeans", "JEANS") == "Jeans"
    assert o.get_category("Super Baggy Fit Jeans", "JEANS") == "Jeans"
    assert o.get_category("Baggy Fit Cargo Pants", "TROUSERS") == "Trousers"
    assert o.get_category("Baggy Fit Jorts", "SHORTS") == "Shorts"


def test_real_non_clothing_is_still_excluded():
    assert o.get_category("Faux Leather Tote Bag", "BAGS") is None
    assert o.get_category("Pack Of 3 Boxers", "UNDERWEAR") is None
    assert o.get_category("Aviator Sunglasses", "SUNGLASSES") is None
    assert o.get_category("Suede Belt", "BELTS & BRACES") is None
    assert o.get_category("Pack Of 2 Short Crew Socks", "SOCKS") is None
    assert o.get_category("Multi-Piece Mesh Sneakers", "CLOSED SHOES") is None
    assert o.get_category("Ribbed Beanie With Label Patch", "CAPS & HATS") is None


def test_blazer_is_a_jacket():
    assert o.get_category("Notched Collar Blazer", "OUTERWEAR") == "Jackets"
